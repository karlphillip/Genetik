"""Audit training-only G decisions on old records or check against live output."""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from analyze import source_slot
from run import check, digest, final, result

# Earlier archive inputs are immutable. Never combine these panels.
ARCHIVES = {
    "840256b559518591fbbf090660cbebab06f4b3d79568b6a8d89417e08dd05c27": "595c32befc528144c7be0e795aa03d7226ba1985fd3fbc3657885301bbb2bab7",
    "28df1ff57731c13b1f413abb65d89e49ce63cb69ca8aed9e4d660585de9cb169": "dc59218f58d831bd8a5439a187f308840ac0be5423bb7b3d6ff8d2f9b181c6c8",
}


def trials(arm):
    return [s.split("\t") for s in arm["raw"].splitlines()[2:-1]]


def route(r):
    runs = r["runs"]
    if "T" not in runs:
        check(final(runs["B"]) != ".", "routing")
        return {"source": "T", "reason": "inherit"}
    t = trials(runs["T"])
    f = trials(runs["F"])
    check(len(t) == len(f) == 8 and t[:7] == f[:7], "prefix")
    budget = sum(int(row[5]) for row in t)
    check(budget == int(result(runs["T"])[3]) <= 1024, "losses")
    origin = source_slot(t[:7], "F", int(r["seed"]))
    check(f[-1][1] == t[origin][1], "first capped")
    if origin == 7:
        check(f == t, "untriggered")
        reason = "ordinary"
    elif final(runs["T"]) != ".":
        check(int(result(runs["T"])[4]) == 7, "admission")
        reason = "protected"
    elif budget > 896:
        reason = "insufficient_slack"
    else:
        reason = "retry"
    extra = reason == "retry"
    source = "F" if extra else "T"
    attempts = int(f[-1][5]) if extra else 0
    check(attempts <= 128 and budget + attempts <= 1024, "extra budget")
    if "G" in runs:
        g = runs["G"]
        check(trials(g) == t + ([f[-1]] if extra else []), "G trials")
        check(
            final(g) == final(runs[source]) and int(result(g)[3]) == budget + attempts, "G outcome"
        )
    return {
        "source": source,
        "reason": reason,
        "spent": budget,
        "extra": attempts,
        "extra_eval": int(f[-1][9]) if extra else 0,
        "f_slot": origin + 1,
    }


def analyze(directory, table):
    raw = (directory / "runs.jsonl.gz").read_bytes()
    archived = digest(raw) in ARCHIVES
    if archived:
        check(digest(table.read_bytes()) == ARCHIVES[digest(raw)], "archive pairing")
    records = list(map(json.loads, gzip.decompress(raw).splitlines()))
    routes = {r["case"]: route(r) for r in records}
    ids = set(routes)
    check(
        len(ids) == len(records)
        and (
            len(ids) == 480
            if archived
            else all("G" in r["runs"] or "T" not in r["runs"] for r in records)
        ),
        "panel",
    )
    with table.open() as f:
        rows = list(csv.DictReader(f))
        outcomes = {(int(r["case"]), r["arm"]): r for r in rows}
    keys = "BTCRF" if archived else "BTCRFG"
    check(
        len(rows) == len(outcomes) and set(outcomes) == {(k, arm) for k in ids for arm in keys},
        "cases",
    )
    for r in records:
        i = r["case"]
        for arm, run in r["runs"].items():
            check(
                (final(run) != ".") == bool(int(outcomes[i, arm]["returned"])), "admission status"
            )

    def group(group_ids):
        def count(arm, metric):
            return sum(
                int(outcomes[k, routes[k]["source"] if arm == "G" else arm][metric])
                for k in group_ids
            )

        g = [routes[k] for k in group_ids]
        return {
            "n": len(g),
            "routes": Counter(d["reason"] for d in g),
            "tally": {
                arm: {m: count(arm, m) for m in ("proof", "strict", "returned")} for arm in "TCFRG"
            },
            "skipped_F_proofs": [
                k
                for k in sorted(group_ids)
                if outcomes[k, "F"]["proof"] == "1"
                and outcomes[k, routes[k]["source"]]["proof"] == "0"
            ],
            "extra_attempts": sum(d.get("extra", 0) for d in g),
            "extra_evaluations": sum(d.get("extra_eval", 0) for d in g),
        }

    panel = {"all": group(ids), "details": routes}
    if archived:
        primary = {k for k in ids if k < 131900600}
        check(len(primary) == 336, "previous primary")
        panel["previous_primary"] = group(primary)
    return panel


if __name__ == "__main__":
    print(
        json.dumps(
            analyze(Path(sys.argv[1]), Path(sys.argv[2]) / "per_case.csv"), sort_keys=True, indent=2
        )
    )
