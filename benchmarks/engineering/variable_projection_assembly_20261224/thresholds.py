#!/usr/bin/env python3
"""Independent strict joint train/interpolation threshold recount."""
from __future__ import annotations

import csv
import math
from pathlib import Path
import sys

LIMITS = (1e-4, 1e-6, 1e-8, 1e-12)


def joint_pass(train: float, interpolation: float, limit: float) -> bool:
    return (math.isfinite(train) and math.isfinite(interpolation) and
            train >= 0.0 and interpolation >= 0.0 and
            train <= limit and interpolation <= limit)


def count(rows, arms):
    out = {arm: [0] * len(LIMITS) for arm in arms}
    seen = {arm: 0 for arm in arms}
    for row in rows:
        # The archived file combines BATCH and FINAL records under a BATCH
        # header, so FINAL fields are positional and have their own schema.
        if not row or row[0] != "FINAL":
            continue
        if len(row) < 8:
            continue
        arm = row[3]
        if arm not in out:
            continue
        seen[arm] += 1
        try:
            tr = float(row[5])
            it = float(row[6])
        except (ValueError, KeyError, TypeError):
            continue
        for i, limit in enumerate(LIMITS):
            out[arm][i] += int(joint_pass(tr, it, limit))
    return out, seen


def read(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.reader(f, delimiter="\t"))[1:]


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: thresholds.py assembly-raw.tsv")
    values, seen = count(read(argv[1]), ("B", "guided", "random"))
    if set(seen.values()) != {4}:
        raise ValueError(f"expected four selected FINAL records per arm: {seen}")
    print("arm\t1e-4\t1e-6\t1e-8\t1e-12")
    for arm in ("B", "guided", "random"):
        print(arm, *values[arm], sep="\t")


if __name__ == "__main__":
    main(sys.argv)
