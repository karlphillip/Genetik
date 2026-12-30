"""Verify captured on-host comparisons without starting a worker or scoring a law."""

import argparse
import gzip
import json
import sys
from pathlib import Path

from compare import check, compare, digest


def verify(stage, directory):
    check(
        digest(stage / "contracts.py")
        == "60c8a1f99c3c829c7cc57ec8d4cf16369f2a88da50870af9430513205bb0898a",
        "wrong contracts",
    )
    sys.path.insert(0, str(stage.resolve()))
    import contracts

    expected = json.loads((directory / "summary.json").read_text())
    extra = expected["extra"]
    ids = (
        {141900000 + i * 100 + j for i in range(8) for j in range(8)}
        if extra
        else set(range(72000, 72018))
    )
    with gzip.open(directory / "records.jsonl.gz", "rt") as f:
        rows = [json.loads(line) for line in f]
    records = {(r["case"], r["policy"], r["build"]): r for r in rows}
    keys = {(i, p, b) for i in ids for p in "NS" for b in ("reference", "candidate")}
    check(
        set(records) == keys and len(rows) == len(keys) == expected["calls"], "coverage"
    )
    check(
        expected["cases"] == len(ids) and expected["matched"] == 2 * len(ids),
        "comparison total",
    )
    check(
        0 < expected["cpu_seconds"] <= 180 and 0 < expected["elapsed_seconds"] <= 300,
        "usage",
    )
    retries, admitted, rss = 0, [], 0
    hashes = set()
    for case in sorted(ids):
        data = [records[case, p, b] for p in "NS" for b in ("reference", "candidate")]
        check(
            all(
                r["failure"] is None
                and r["returncode"] == 0
                and 0 <= r["process_cpu_seconds"] <= 3
                and 0 <= r["elapsed_seconds"] <= 10
                for r in data
            ),
            "worker",
        )
        for field in ("family", "grid", "training_sha256", "draw"):
            check(len({r[field] for r in data}) == 1, field)
        hashes.add(data[0]["training_sha256"])
        originals = {}
        for p in "NS":
            originals[p] = contracts.parse_output(
                records[case, p, "reference"]["stdout"], p
            )
            contracts.validate_winner(originals[p])
            rss = max(
                rss, compare(records[case, p, "candidate"]["stdout"], originals[p])
            )
        route = contracts.validate_hybrid(
            originals["N"], originals["S"], data[0]["draw"]
        )
        if route["selected_slot_zero_based"] >= 0:
            retries += 1
            if originals["S"].final[5] != ".":
                admitted.append(case)
    check(len(hashes) == len(ids), "repeated input")
    check(
        retries == expected["retries"]
        and len(admitted) == expected["admitted_retries"],
        "routes",
    )
    check(rss == expected["candidate_max_rss_kib"], "peak RSS")
    check(not extra or admitted, "no successful profiled retry in the extra fixtures")
    print(
        f"{2 * len(ids)} verified comparisons, {retries} retries, admitted on {admitted}"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", type=Path)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    verify(args.stage, args.directory)
