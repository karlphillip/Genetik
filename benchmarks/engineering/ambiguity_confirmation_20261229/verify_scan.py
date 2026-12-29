"""Audit completeness at the saved centers. No optimizer, target laws or assessment data."""

import itertools
import json
import math
import struct
import sys
from pathlib import Path

from score import read_closed

from dataset import check, rows
from polish import compact, forms, parse, remove_small, render


def band(v):
    x = abs(v)
    # The archived centers are finite normal numbers well away from zero.
    key = struct.unpack(">Q", struct.pack(">d", x))[0]
    return [struct.unpack(">d", struct.pack(">Q", key + i))[0] for i in [0, -1, 1, -2, 2]]


def compile_tree(t):
    if t[0] == "p":
        return lambda x, p: p[t[1]]
    if t[0] == "x":
        return lambda x, p: x[t[1]]
    f = compile_tree(t[1])
    if len(t) == 2:
        op = {"exp": math.exp, "sin": math.sin, "cos": math.cos}[t[0]]
        return lambda x, p: op(f(x, p))
    g = compile_tree(t[2])
    if t[0] == "+":
        return lambda x, p: f(x, p) + g(x, p)
    if t[0] == "-":
        return lambda x, p: f(x, p) - g(x, p)
    check(t[0] == "*", "operator")
    return lambda x, p: f(x, p) * g(x, p)


def audit(folder):
    modes = checks = count = match = 0
    for i, (src, p, _) in enumerate(read_closed(folder)):
        if not p or "ind" not in p:
            continue
        samples = rows(i, src["case"], "train", src["sha"])
        ys = [struct.pack(">d", x[-1]) for x in samples]
        t, values = parse(src["expression"])
        root, starts = compact(remove_small(t, values), values)
        trees = forms(root)
        fns = list(map(compile_tree, trees))
        for mode in ("ind", "tied"):
            saved = p[mode]
            if not saved["candidates"]:
                continue
            groups = saved["groups"]
            modes += 1
            hits = []
            n = m = 0
            coords = [band(saved["center"][g[0]]) for g in groups]
            for selection in itertools.product(*coords):
                if max(selection) > 2:
                    continue
                q = [0.0] * len(starts)
                for j, group in enumerate(groups):
                    for pos in group:
                        q[pos] = math.copysign(selection[j], starts[pos])
                for order, fn in enumerate(fns):
                    n += 1
                    for k, x in enumerate(samples):
                        m += 1
                        if struct.pack(">d", fn(x, q)) != ys[k]:
                            break
                    else:
                        hits.append({"p": q, "order": order, "expr": render(trees[order], q)})
            check(
                (n, m, hits) == (saved["candidates"], saved["checks"], saved["hits"]),
                (src["case"], mode, "candidate enumeration"),
            )
            count += n
            checks += m
            match += len(hits)
    return {"modes": modes, "evaluations": checks, "candidates": count, "matches": match}


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), sort_keys=True))
