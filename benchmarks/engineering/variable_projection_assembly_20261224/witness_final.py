#!/usr/bin/env python3
"""Post-selection interval counterexamples for the four archived trajectories."""
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "equation_discovery_20261221" / "equation_witness"))
from witness import check


def main():
    results = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results"
    targets = {}
    with (results / "reference-targets.tsv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            targets[row["seed"]] = (row["family"], row["target_expression"])
    out = []
    with (results / "final-results.tsv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            family, target = targets[row["seed"]]
            if family != row["family"]:
                raise ValueError("target family mismatch")
            box = [[0.02, 2.5], [0.02, 2.5]] if family == "log_radical" else [[-1.44, 1.44]] * 3
            out.append(check({
                "id": f"{family}/{row['seed']}/{row['arm']}",
                "target": target,
                "expression": row["expression"],
                "box": box,
            }))
    with (results / "witnesses.jsonl").open("w", encoding="utf-8", newline="") as f:
        for result in out:
            f.write(json.dumps(result, sort_keys=True) + "\n")
    counts = {}
    for row in out:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(counts)


if __name__ == "__main__":
    main()
