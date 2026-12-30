"""Direct timing of the pinned polish solver with only single-step guard trials."""

import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from polish import evaluator, parse, same, solve


def process(expr, rows):
    data = solve(expr, rows)
    s, status = data["choices"]["U"]
    checks = trials = 0
    collisions = []
    if status == "matched":
        tree, p = parse(s)
        f = evaluator(tree)
        for j in reversed(range(len(p))):
            for d in (-math.inf, math.inf):
                q = list(p)
                q[j] = math.nextafter(q[j], d)
                if abs(q[j]) > 2:
                    continue
                trials += 1
                for row in rows:
                    checks += 1
                    if not same(f(row, q), row[3]):
                        break
                else:
                    collisions.append(j)
    return {
        "G": [expr, "veto"] if collisions else [s, status],
        "U": [s, status],
        "trials": trials,
        "checks": checks,
        "collisions": collisions,
    }


for line in sys.stdin:
    source = line.strip()
    samples = [tuple(map(float, next(sys.stdin).split())) for _ in range(128)]
    before = time.process_time()
    result = process(source, samples)
    result["cpu"] = time.process_time() - before
    print(json.dumps(result, allow_nan=False))
