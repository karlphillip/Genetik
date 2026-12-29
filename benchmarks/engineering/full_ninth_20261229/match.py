"""Compare live N with every saved ordinary fit and eligible prior trial.
Uses separate checkouts at the two original commits. Does no fitting."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from fixtures import CONTROL
from run import check, final, result


def read(path):
    return {
        r["case"]: r
        for r in map(
            json.loads, gzip.decompress((path / "runs.jsonl.gz").read_bytes()).splitlines()
        )
    }


def compare(folder, previous, legacy):
    current = read(folder)
    archives = [read(previous), read(legacy)]
    names = [
        "record",
        "index",
        "rank",
        "affine",
        "tangent",
        "attempts",
        "initial_relative",
        "final_relative",
        "L2",
        "evaluations",
        "seed",
        "fit",
        "reconstruction",
        "limit",
        "stop",
    ]
    counts = Counter()
    diffs = {}
    for key, c in CONTROL.items():
        i = int(key)
        special = c["group"] == "legacy"
        before = archives[special][i]
        now = current[i]
        check(now["sha"] == before["sha"] and now["seed"] == before["seed"], "binding")
        t = before["runs"]["T"]
        observed = now["runs"]["N"]
        lines = observed["raw"].splitlines()
        original = t["raw"].splitlines()
        prefix = [z.split("\t") for z in original[2:-1]]
        flags = set()
        if original[:2] != lines[:2]:
            flags.add("pool")
        if final(t) == "." and "128" in [z[5] for z in prefix[2:7]]:
            donor = before["runs"]["F" if special else "D"]
            prefix.append(donor["raw"].splitlines()[-2].split("\t"))
            counts["extra"] += 1
        counts["cases"] += 1
        counts["ordinary"] += 8
        if final(observed) != c["expression"]:
            flags.add("winner")
        if result(observed)[3] != str(c["loss"]):
            flags.add("total_charge")
        if len(prefix) != len(lines) - 3:
            flags.add("start_count")
        for a, b in zip(prefix, [v.split("\t") for v in lines[2:-1]], strict=False):
            check(len(a) == len(b) == len(names), "trial columns")
            flags.update(name for name, u, v in zip(names, a, b, strict=True) if u != v)
        if flags:
            diffs[key] = sorted(flags)
    return {"counts": counts, "differences": diffs}


if __name__ == "__main__":
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
