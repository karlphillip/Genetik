"""Optional provenance audit against the two previous checkouts. No fit calls."""

import gzip
import json
import sys
from pathlib import Path

from fixtures import CONTROL
from run import check, final, result


def records(path):
    return list(map(json.loads, gzip.decompress(path.read_bytes()).splitlines()))


def main(prior, parent):
    old_rows = records(prior / "runs.jsonl.gz")
    old_scores = records(prior / "scores.jsonl.gz")
    names = set()
    for r in old_rows:
        if "T" not in r["runs"]:
            continue
        model = r["runs"]["T"]
        raw = model["raw"].splitlines()
        first = [x.split("\t") for x in raw[2:9]]
        stalled = any(row[5] == "128" for row in first[2:])
        if (
            final(model) == "."
            and stalled
            and sum(int(line.split("\t")[5]) for line in raw[2:10]) > 896
        ):
            names.add(str(r["case"]))
    check(names == set(CONTROL) - {"133900028"}, "insufficient slack panel")
    old_rows.append(records(parent / "incident/scan.jsonl.gz")[-1])
    old_scores.append(records(parent / "incident/scores.jsonl.gz")[-1])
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
        for a in "BTF":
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
    print("verified all 17 insufficient-slack records and the displacement incident")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
