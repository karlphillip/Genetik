"""Audit the eighth-slot wins and account for alternative exponential forms."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import sympy as sp

from crosscheck import exact
from fixtures import stratum
from guard import trials
from run import HERE, check, final, result


def main():
    check(len(sys.argv) in (1, 3), "optional arguments PANEL CROSS_JSON")
    directory = HERE / "evidence" if len(sys.argv) == 1 else Path(sys.argv[1])
    cross = directory / "cross.json" if len(sys.argv) == 1 else Path(sys.argv[2])
    with gzip.open(directory / "runs.jsonl.gz") as f:
        runs = list(map(json.loads, f))
    extra = Counter(v["arm"] for v in json.loads(cross.read_text())["additional"])
    counts = Counter()
    for r in runs:
        if stratum(r["case"]) != "rank_six":
            continue
        arm = r["runs"]["T"]
        t = trials(arm)
        if final(arm) == ".":
            counts["declined"] += 1
            continue
        key = next(i for i, row in enumerate(t) if float(row[7]) <= 1.0e-12)
        counts["accepted"] += 1
        counts["has_capped_pair"] += int(any(int(v[5]) == 128 for v in t[2:7]))
        check(key == 6 and int(result(arm)[4]) == 7, "admission sequence")
        for idx in (6, 7):
            diff = exact(t[idx][12]) - exact(r["target"])
            if sp.expand(diff, power_exp=False) == 0:
                counts["restricted_" + str(idx + 1)] += 1
            if sp.expand(diff) == 0:
                counts["expanded_" + str(idx + 1)] += 1
    print(
        json.dumps(
            {"rank_six_T": counts, "additional_selected_by_arm": extra}, indent=2, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
