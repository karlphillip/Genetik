"""Descriptive audit of the earlier development panel. Never part of confirmation."""

import gzip
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from analyze import identity, source_slot
from diagnose import trials
from fixtures import FAMILIES
from run import check, digest

OLD = {
    "6a6454c812a5e6398cb67875ae2e74d52fb132cb6dd00a12e05c6f7f70b1b01c",
    "e22e7a20215b5c1d86c641d0ac0bbe0e2f6714cf55d41ac43e3e9f33542caad5",
}


def inspect(path):
    data = path.read_bytes()
    check(digest(data) in OLD, "expected a development archive")
    rows = [json.loads(line) for line in gzip.decompress(data).splitlines()]
    check(len(rows) == 272, "old schedule")
    counts = Counter()
    for r in rows:
        if r["name"] not in FAMILIES[:6] or "T" not in r["runs"]:
            continue
        t, z = [trials(r["runs"][k]) for k in "TZ"]
        choice = source_slot(t[:7], "C", 0)
        if choice == 7:
            continue
        eligible = [i for i in range(2, 7) if int(t[i][5]) == 128]
        counts["trigger"] += 1
        counts["C_F_agree"] += int(choice == eligible[0])
        for i in eligible:
            check(t[i][:5] == z[i][:5], "earlier slot binding")
        for metric in ("proof", "return"):

            def qualifies(y, metric=metric, target=r["target"]):
                return float(y[7]) <= 1.0e-12 and (metric == "return" or identity(y[12], target))

            wins = [i for i in eligible if qualifies(z[i])]
            counts[metric + "_any"] += bool(wins)
            counts[metric + "_C"] += choice in wins
            counts[metric + "_F"] += eligible[0] in wins
            counts[metric + "_T"] += qualifies(t[7])
            counts[metric + "_random_expectation"] += Fraction(len(wins), len(eligible))
    return counts


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), default=str, indent=2, sort_keys=True))
