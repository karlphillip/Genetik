"""Exploratory offline comparison. No fitting and no estimated runtime.

Inspect the two singles. Defer single two and conditionally replace it
instead of displacing the sixth pair. Only use an actual logged retry
of the intended basis, training input and allowance.
"""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from fixtures import CONTROL
from run import HERE, check, digest, final, result


def trials(v):
    return [s.split("\t") for s in v["raw"].splitlines()[2:-1]]


def route(a):
    t = trials(a["T"])
    f = trials(a["F"])
    check(len(t) == len(f) == 8 and t[:7] == f[:7], "prefix")
    available = [i for i in (0, 2, 3, 4, 5, 6, 7) if float(t[i][7]) <= 1.0e-12]
    eligible = [i for i in range(2, 7) if int(t[i][5]) == 128]
    replace = bool(eligible and not available)
    if replace:
        check(f[-1][1] == t[eligible[0]][1] and f[-1][1] != t[-1][1], "unobserved retry")
        check(final(a["F"]) == "." or result(a["F"])[4] == "7", "winner mismatch")
    cost = int(result(a["T"])[3]) + (int(f[-1][5]) - int(t[1][5]) if replace else 0)
    check(0 < cost <= 1024, "budget")
    return "F" if replace else "T", cost


def assess(path, kind, seen):
    with (path / "per_case.csv").open() as f:
        scores = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(f)}
    runs = path / "runs.jsonl.gz"
    data = list(map(json.loads, gzip.decompress(runs.read_bytes()).splitlines()))
    counts = Counter()
    changed = {}
    losing = {}
    for r in data:
        i = r["case"]
        if kind == "fresh" and str(i) in CONTROL:
            continue
        if kind == "incident" and i != 133900028:
            continue
        check(i not in seen and r["sha"] not in seen, "overlap")
        seen.update((i, r["sha"]))
        counts["cases"] += 1
        a = r["runs"]
        origin = "T"
        if "T" in a:
            counts["routed"] += 1
            origin, spent = route(a)
            counts["schedule_attempts"] += spent
            t = trials(a["T"])
            j = int(result(a["T"])[4])
            for k in (0, 1, 7):
                counts[f"slot_{k + 1}_admitted"] += int(float(t[k][7]) <= 1.0e-12)
                counts[f"slot_{k + 1}_winner"] += int(j == k)
            if origin == "F":
                counts["deferred_replaced"] += 1
                counts["second_slot_attempts_replaced"] += int(t[1][5])
                counts["successful_retries"] += int(final(a["F"]) != ".")
                changed[i] = spent
            if (
                kind == "fresh"
                and scores[i, "F"]["proof"] == "1"
                and scores[i, "J"]["proof"] == "0"
            ):
                f = trials(a["F"])
                q = trials(a["J"])
                check(origin == "F" and (len(q) == 8 or q[-1][10] == f[-1][10]), "choice")
                losing[i] = {
                    "family": r["name"],
                    "original_costs": [int(s[5]) for s in t],
                    "retry_origin": 1 + [s[1] for s in t].index(f[-1][1]),
                    "J_cap": int(q[-1][13]) if len(q) == 9 else 0,
                    "F_spent": int(f[-1][5]),
                    "J_spent": int(q[-1][5]) if len(q) == 9 else 0,
                    "J_stop": q[-1][14] if len(q) == 9 else "no_budget",
                }
        for k in ("proof", "strict", "returned"):
            for name in ("T", "F", "deferred"):
                counts[name + "_" + k] += int(scores[i, origin if name == "deferred" else name][k])
    return {
        "counts": counts,
        "runs_sha256": digest(runs.read_bytes()),
        "deferred_case_attempts": changed,
        "F_only_vs_J": losing,
    }


if __name__ == "__main__":
    seen = set()
    inputs = {"fresh": HERE / "evidence", "incident": HERE / "evidence"}
    if len(sys.argv) > 1:
        check(len(sys.argv) == 3, "optional earlier directories")
        inputs.update(first=Path(sys.argv[1]), translation=Path(sys.argv[2]))
    print(
        json.dumps(
            {tag: assess(folder, tag, seen) for tag, folder in inputs.items()},
            sort_keys=True,
            indent=2,
        )
    )
