"""Descriptive splits only. Read completed records, no fitting or policy changes."""

import ast
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from fixtures import CONTROL
from run import check, final, result


def normalized(text):
    """Remove only variable naming, retaining every operation and literal."""
    names = {}
    tree = ast.parse(text, mode="eval")

    class Rename(ast.NodeTransformer):
        def visit_Name(self, node):
            if node.id in ("x0", "x1", "x2"):
                node.id = names.setdefault(node.id, f"x{len(names)}")
            return node

    return ast.dump(Rename().visit(tree))


def split(folder, audit):
    with (audit / "per_case.csv").open() as f:
        table = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(f)}
    data = [
        json.loads(line)
        for line in gzip.decompress((folder / "runs.jsonl.gz").read_bytes()).splitlines()
    ]
    new = [r for r in data if str(r["case"]) not in CONTROL]
    check(len(new) == 256, "fresh count")
    splits = {}
    for grid in (False, True):
        rows = [r for r in new if r["grid"] == grid]
        splits["grid" if grid else "continuous"] = {
            "n": len(rows),
            "distinct_templates_up_to_variable_names": len({normalized(r["target"]) for r in rows}),
            "by_policy": {
                a: {
                    k: sum(int(table[r["case"], a][k]) for r in rows)
                    for k in ("proof", "strict", "returned")
                }
                for a in "TJNR"
            },
        }

    def trial(run):
        return [s.split("\t") for s in run["raw"].splitlines()[2:-1]]

    def delta(case, metric):
        return int(table[case, "N"][metric]) - int(table[case, "J"][metric])

    events = Counter()
    families = Counter()
    cases = []
    for r in new:
        i = r["case"]
        runs = r["runs"]
        if "N" not in runs:
            continue
        n = trial(runs["N"])
        j = trial(runs["J"])
        t = trial(runs["T"])
        check(t == n[:8] == j[:8], "ordinary trials")
        if len(n) == 8:
            check(len(j) == 8 and final(runs["N"]) == final(runs["J"]), "inactive")
            events["no_retry"] += 1
            continue
        remaining = 1024 - int(result(runs["T"])[3])
        events["retry"] += 1
        if n[-1][1] != trial(runs["R"])[-1][1]:
            events["random_changed_source"] += 1
        if remaining >= 128:
            events["same_cap"] += 1
            check(n == j, "same cap")
            continue
        costs = [int(result(runs[a])[3]) for a in "JN"]
        if remaining == 0:
            events["J_skipped"] += 1
        else:
            events["J_partial"] += 1
        extra = costs[1] - costs[0]
        events["extra_attempts"] += extra
        events["above_1024"] += int(costs[1] > 1024)
        events["different_selection"] += int(final(runs["N"]) != final(runs["J"]))
        if delta(i, "proof") == 1:
            families[r["name"]] += 1
        cases.append(
            {
                "case": i,
                "family": r["name"],
                "grid": r["grid"],
                "J_allowance": remaining,
                "J_spent": int(j[8][5]) if len(j) > 8 else 0,
                "N_spent": int(n[8][5]),
                "extra": extra,
                "N_total": costs[1],
                "N_stop": n[8][14],
                "proof_delta": delta(i, "proof"),
                "strict_delta": delta(i, "strict"),
            }
        )
    for name in ("strict", "proof"):
        check(
            sum(c[name + "_delta"] for c in cases) == sum(delta(r["case"], name) for r in new),
            "unattributed change",
        )
    return {
        "by_coefficient_draw": splits,
        "counts": events,
        "added_proofs": families,
        "budget_sensitive_cases": cases,
    }


if __name__ == "__main__":
    print(json.dumps(split(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
