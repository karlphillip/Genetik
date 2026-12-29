"""Independently replay both vetoes from the closed U expression and training rows."""

import itertools
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from score import read_closed

from dataset import check, rows
from polish import forms, parse, render
from verify_scan import band, compile_tree


def adjacent(x):
    a = band(x)
    return (x, a[1], a[2]) if x > 0 else (x, -a[2], -a[1])


def audit(folder):
    result = Counter()
    maxima = Counter()
    for i, (src, p, decisions) in enumerate(read_closed(folder)):
        result["inputs"] += 1
        if not p:
            result["refusals"] += 1
            continue
        tree, values = parse(src["expression"])
        data = rows(i, src["case"], "train", src["sha"])
        labels = [struct.pack(">d", r[3]) for r in data]
        incumbent = compile_tree(tree)
        exact = sum(
            struct.pack(">d", incumbent(row, values)) == ys
            for row, ys in zip(data, labels, strict=True)
        )
        check(p["exact"] == exact and (exact == 128) == ("ind" not in p), "incumbent")
        s, status = decisions["U"]
        if status != "matched":
            check(
                p["guard"] is None and all(x[0] == src["expression"] for x in decisions.values()),
                "no change",
            )
            continue
        result["replacements"] += 1
        t, v = parse(s)
        z = p["guard"]
        hits = []
        single_veto = any_veto = False
        evaluations = trials = single_checks = single_trials = 0
        # Loop through layouts first, then coordinates, opposite to training.
        for j, expr in enumerate(forms(t)):
            fn = compile_tree(expr)
            for vec in itertools.product(*[adjacent(x) for x in v]):
                if vec == v or max(map(abs, vec)) > 2:
                    continue
                ids = [i for i in range(len(vec)) if vec[i] != v[i]]
                single = len(ids) == 1 and j == 0
                trials += 1
                single_trials += int(single)
                for k, r in enumerate(data):
                    evaluations += 1
                    single_checks += int(single)
                    if struct.pack(">d", fn(r, vec)) != labels[k]:
                        break
                else:
                    single_veto |= single
                    any_veto = True
                    hits.append((single, tuple(ids), j, render(expr, vec)))
        saved = [
            (x["single"], tuple(x["indices"]), x["order"], x["expression"]) for x in z["collisions"]
        ]
        check(sorted(hits) == sorted(saved), "collision coverage")
        for arm, veto in [("G", single_veto), ("H", any_veto)]:
            check(
                decisions[arm] == ((src["expression"], "veto") if veto else (s, "matched")),
                "selection",
            )
            result[arm + "_veto"] += int(veto)
        work = {
            "trials": trials,
            "checks": evaluations,
            "single_trials": single_trials,
            "single_checks": single_checks,
        }
        check(all(z[k] == w for k, w in work.items()), "work counters")
        result.update(work)
        result["collisions"] += len(hits)
        for k, w in work.items():
            maxima[k] = max(maxima[k], w)
    return {"totals": dict(result), "max": dict(maxima)}


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), sort_keys=True, indent=2))
