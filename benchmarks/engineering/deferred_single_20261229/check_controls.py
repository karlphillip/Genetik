"""Optional provenance audit against the previous x86-64 checkout. No fit calls."""

import gzip
import json
import sys
from pathlib import Path

from fixtures import CONTROL
from run import check, final, result


def records(path):
    return list(map(json.loads, gzip.decompress(path.read_bytes()).splitlines()))


def main(prior):
    old_rows = records(prior / "runs.jsonl.gz")
    old_scores = records(prior / "scores.jsonl.gz")
    from analyze import identity

    def recovered(row, arm):
        value = final(row["runs"][arm])
        return value != "." and identity(value, row["target"])

    losses = {
        str(row["case"])
        for row in old_rows
        if row["case"] >= 134900000
        and "F" in row["runs"]
        and recovered(row, "F")
        and not recovered(row, "J")
    }
    check(losses == set(CONTROL) - {"133900028"} and len(losses) == 12, "previous F gains")
    matched = set()
    for row, s in zip(old_rows, old_scores, strict=True):
        check(row["case"] == s["case"], "case order")
        key = str(row["case"])
        if key not in CONTROL:
            continue
        check(key not in matched, "duplicate")
        saved = CONTROL[key]
        check(
            row["target"] == saved["target"]
            and s["sha"] == saved["sha"]
            and row["sha"] == s["sha"][0]
            and row["seed"] == saved["seed"],
            "bindings",
        )
        for a in "BTFJ":
            arm = row["runs"][a]
            values = saved["prior"][a]
            check(values["expression"] == final(arm), "output")
            check(values["loss"] == int(result(arm)[4 if a == "B" else 3]), "loss counter")
            check(
                values["choices"]
                == [int(line.split("\t")[1]) for line in arm["raw"].splitlines()[2:-1]],
                "sources",
            )
        matched.add(key)
    check(matched == set(CONTROL), "missing IDs")
    print("verified all 12 previously missed proofs and the displacement incident")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
