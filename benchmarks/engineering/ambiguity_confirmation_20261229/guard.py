"""Training-only ambiguity tests for the prior U candidate."""

import itertools
import json
import math
import sys
import time

from dataset import check
from polish import evaluator, forms, parse, render, same, solve


def inspect(s, points):
    tree, p = parse(s)
    variants = forms(tree)
    functions = [evaluator(form) for form in variants]
    check(len(points) == 128 and all(same(functions[0](x, p), x[3]) for x in points), "proposal")
    axes = [(a, math.nextafter(a, -math.inf), math.nextafter(a, math.inf)) for a in p]
    count = checks = single = single_checks = 0
    collisions = []
    for q in itertools.product(*axes):
        if q == p or max(map(abs, q)) > 2:
            continue
        changed = [i for i, (u, v) in enumerate(zip(p, q, strict=True)) if u != v]
        for j, fn in enumerate(functions):
            simple = len(changed) == 1 and j == 0
            count += 1
            single += simple
            for row in points:
                checks += 1
                single_checks += simple
                if not same(fn(row, q), row[3]):
                    break
            else:
                collisions.append(
                    {
                        "single": simple,
                        "indices": changed,
                        "order": j,
                        "expression": render(variants[j], q),
                    }
                )
                check(len(collisions) <= 256, "collision storage")
    check(count <= (3**6 - 1) * 27 and checks <= 2515968, "guard bound")
    return {
        "checks": checks,
        "trials": count,
        "single_trials": single,
        "single_checks": single_checks,
        "collisions": collisions,
    }


def choices(old, choice, probe):
    proposed, status = choice
    if status != "matched":
        check(probe is None and old == proposed, "nonproposal")
        return {"G": (proposed, status), "H": (proposed, status)}
    flagged = probe["collisions"]
    return {
        arm: (old, "veto") if clash else (proposed, status)
        for arm, clash in [("G", any(c["single"] for c in flagged)), ("H", bool(flagged))]
    }


def guarded(expression, rows):
    start = time.process_time()
    p = solve(expression, rows)
    middle = time.process_time()
    u = p["choices"]["U"]
    probe = inspect(u[0], rows) if u[1] == "matched" else None
    p["guard"] = probe
    p["guarded"] = choices(expression, u, probe)
    return {"proposal": p, "solve_cpu": middle - start, "guard_cpu": time.process_time() - middle}


if __name__ == "__main__":
    data = json.load(sys.stdin)
    check(set(data) == {"expression", "rows"}, "worker input")
    print(json.dumps(guarded(**data), allow_nan=False))
