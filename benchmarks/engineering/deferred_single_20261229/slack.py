"""Post-hoc work bounds for keeping the two contentious starts. No new fits."""

import csv
import gzip
import json
import sys
from pathlib import Path

from fixtures import CONTROL
from run import check, final, result


def analyze(directory, audit):
    with (audit / "per_case.csv").open() as f:
        values = {(int(r["case"]), r["arm"]): r for r in csv.DictReader(f)}
    output = {}
    for line in gzip.decompress((directory / "runs.jsonl.gz").read_bytes()).splitlines():
        rec = json.loads(line)
        i = rec["case"]
        runs = rec["runs"]
        subset = (
            "controls"
            if str(i) in CONTROL
            else ("challenge" if rec["name"] == "challenge" else "fresh")
        )
        for a, b in (("T", "D"), ("D", "T")):
            group = output.setdefault(subset, {}).setdefault(
                a + "_first",
                {
                    "n": 0,
                    "primary_attempts": 0,
                    "added_attempts": 0,
                    "max_total": 0,
                    "total_excess": 0,
                    "excess_cases": 0,
                    "returns": 0,
                    "proofs": 0,
                    "strict": 0,
                    "rescued": [],
                    "details": [],
                },
            )
            group["n"] += 1
            base = 0
            extra = 0
            selected = a
            if a in runs:

                def trace(key, runs=runs):
                    return [r.split("\t") for r in runs[key]["raw"].splitlines()[2:-1]]

                t = trace("T")
                d = trace("D")
                check(len(t) == len(d) == 8 and [t[0], *t[2:]] == d[:7], "common prefix")
                spent = int(result(runs[a])[3])
                base = spent
                eligible = [j for j in range(2, 7) if int(t[j][5]) == 128]
                trigger = bool(eligible) and all(
                    float(t[j][7]) > 1.0e-12 for j in (0, 2, 3, 4, 5, 6, 7)
                )
                if trigger:
                    check(
                        d[7][:5] == t[eligible[0]][:5] and d[7][10] != t[eligible[0]][10],
                        "intercept",
                    )
                else:
                    check(d[7] == t[1] and final(runs["D"]) == final(runs["T"]), "fallback")
                if trigger and final(runs[a]) == ".":
                    # Both eight-start schedules were actually fitted. Only
                    # the cost and outcome of the extra last start are replayed.
                    addition = d[7] if a == "T" else t[1]
                    check(int(addition[13]) == 128, "full start")
                    extra = int(addition[5])
                    admitted = float(addition[7]) <= 1.0e-12
                    check(admitted == (final(runs[b]) != "."), "admission")
                    if admitted:
                        check(final(runs[b]) == addition[12], "winning fit")
                        selected = b
                        group["rescued"].append(i)
                    group["details"].append(
                        {
                            "case": i,
                            "remaining": 1024 - spent,
                            "observed_cost": extra,
                            "admitted": admitted,
                            "proof": int(values[i, selected]["proof"]),
                            "strict": int(values[i, selected]["strict"]),
                        }
                    )
            group["primary_attempts"] += base
            group["added_attempts"] += extra
            total = base + extra
            check(total <= 1152, "upper bound")
            group["max_total"] = max(group["max_total"], total)
            group["total_excess"] += max(0, total - 1024)
            group["excess_cases"] += int(total > 1024)
            group["proofs"] += int(values[i, selected]["proof"])
            group["strict"] += int(values[i, selected]["strict"])
            group["returns"] += int(values[i, selected]["returned"])
    return output


if __name__ == "__main__":
    print(json.dumps(analyze(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
