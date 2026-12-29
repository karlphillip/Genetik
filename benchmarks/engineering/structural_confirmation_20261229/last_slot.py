"""Post-hoc sensitivity only. Recombine stored trials, with no new fit or score."""

import gzip
import json
import sys
from pathlib import Path

from analyze import arms_match, identity
from diagnose import trials
from fixtures import FAMILIES
from run import check, final, result


def choose(t):
    # No family, law, baseline winner, eighth fit, or assessment is visible here.
    previous = t[:7]
    check(len(previous) == 7, "prefix")
    if any(float(row[7]) <= 1.0e-12 for row in previous):
        return None
    stuck = [i for i in range(2, 7) if int(previous[i][5]) == 128]
    if not stuck:
        return None
    return min(stuck, key=lambda i: (float(previous[i][7]), i))


def replay(record):
    r = record["runs"]
    if "T" not in r:
        return final(r["B"]), None, 0
    arms_match(r)
    t, z = trials(r["T"]), trials(r["Z"])
    index = choose(t[:7])
    last = t[7] if index is None else z[index]
    items = t[:7] + [last]
    attempts = sum(int(y[5]) for y in items)
    check(len(items) == 8 and attempts <= 1024, "work")
    eligible = [(float(y[8]), i) for i, y in enumerate(items) if float(y[7]) <= 1.0e-12]
    expr = items[min(eligible)[1]][12] if eligible else "."
    if index is None:
        check(expr == final(r["T"]), "reference selection")
    return expr, index, attempts


def inspect(root):
    with gzip.open(root / "runs.jsonl.gz", "rb") as stream:
        records = [json.loads(line) for line in stream]
    check(len(records) == 272, "complete panel")
    decisions = [replay(record) for record in records]
    output = {}
    for key, subset in (
        ("primary", FAMILIES[:6]),
        ("offset", FAMILIES[10:]),
        ("other", FAMILIES[6:10]),
    ):
        rows = []
        for r, (choice, index, attempts) in zip(records, decisions, strict=True):
            if r["name"] not in subset:
                continue
            t = r["runs"].get("T")
            original = final(t or r["runs"]["B"])
            rows.append(
                {
                    "case": r["case"],
                    "family": r["name"],
                    "replacement_index": index,
                    "attempts": attempts,
                    "T_attempts": int(result(t)[3]) if t else 0,
                    "proof": int(choice != "." and identity(choice, r["target"])),
                    "T_proof": int(original != "." and identity(original, r["target"])),
                    "returned": int(choice != "."),
                    "T_returned": int(original != "."),
                    "changed": choice != original,
                }
            )
        output[key] = {
            "n": len(rows),
            "sums": {
                k: sum(r[k] for r in rows)
                for k in (
                    "attempts",
                    "T_attempts",
                    "proof",
                    "T_proof",
                    "returned",
                    "T_returned",
                    "changed",
                )
            },
            "gains": [r["case"] for r in rows if r["proof"] > r["T_proof"]],
            "losses": [r["case"] for r in rows if r["proof"] < r["T_proof"]],
            "substitutions": [r for r in rows if r["replacement_index"] is not None],
        }
    return output


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))
